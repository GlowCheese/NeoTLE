import logging
import disnake

from disnake import OptionType
from disnake.ext import commands

from lv0.common import chunkify
from lv0.embeds_etc import embed_cheese

from lv1.paginator import paginate
from lv1.wrapper import interaction_check


logger = logging.getLogger(__name__)
_COGS_NAMES = [
    "Gitgud",
    "Meta",
    "Playground",
    "Plot",
    "Profile",
    "Reminder",
    "Duel"]


class Help(commands.Cog):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command()
    async def help(
        self, inter: disnake.ApplicationCommandInteraction,
        plugin: commands.option_enum(_COGS_NAMES) = None  # type: ignore
    ):
        """
        NeoTLE help assistant for Plugins Commands

        Parameters
        ----------
        plugin: Which plugin you want to see the commands of.
        """
        await inter.response.defer()

        # plugin is specified -> send cog help
        if plugin:
            for cog in self.bot.cogs.values():
                if cog.qualified_name == plugin:
                    await self._send_cog_help(inter, cog)
            return

        # get all cogs
        cogs: list[commands.Cog] = []
        for cog in self.bot.cogs.values():
            if cog.qualified_name in _COGS_NAMES:
                cogs.append(cog)

        # create embed
        embed = embed_cheese()
        avatar = self.bot.user.display_avatar
        embed.set_author(name='NeoTLE Plugins Commands', icon_url=avatar)
        for name in _COGS_NAMES:
            embed.add_field(name=name, value=f"`/help {name.lower()}`")

        # create select
        select = disnake.ui.Select()
        for cog in cogs:
            select.add_option(
                label=cog.qualified_name,
                description=cog.description
            )

        # select callback
        @interaction_check(inter.author.id)
        async def select_callback(_: disnake.MessageInteraction):
            for cog in cogs:
                if cog.qualified_name == select.values[0]:
                    await self._send_cog_help(inter, cog)
        select.callback = select_callback

        # send message
        view = disnake.ui.View()
        view.add_item(select)
        await inter.edit_original_response(embed=embed, view=view)

    async def _send_cog_help(
            self, inter: disnake.ApplicationCommandInteraction, cog: commands.Cog):
        # get all slash commands
        cmds: list[commands.InvokableApplicationCommand] = []
        for cmd in cog.get_application_commands():
            try:
                if not await cmd.can_run(inter):
                    continue
                if isinstance(cmd, commands.SubCommand) \
                        or isinstance(cmd, commands.InvokableSlashCommand) \
                        and all(opt.type != OptionType.sub_command for opt in cmd.body.options):
                    cmds.append(cmd)
            except commands.CommandError:
                pass

        # make pages from cmd chunks
        pages: list[disnake.Embed] = []
        for chunk in chunkify(cmds, 5):
            desc = cog.description

            for cmd in chunk:
                desc += f"\n\n</{cmd.qualified_name}:"
                cmd_description = cmd.body.description

                if isinstance(cmd, commands.SubCommand):
                    cmd = cmd.parent
                cmd = self.bot.get_global_command_named(cmd.name)

                desc += f"{cmd.id}>\n{cmd_description}"

            embed = embed_cheese(
                description=desc,
                title=cog.qualified_name + " Plugin"
            )
            pages.append(embed)

        await inter.edit_original_response("Please wait...", view=None)
        await paginate(inter.author.id, await inter.original_response(), pages)
        await inter.edit_original_response("")


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Help(bot))
