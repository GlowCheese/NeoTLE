import math
import random
import logging
import disnake

from disnake.ext import commands
from disnake.utils import MISSING

from constants import FAIL_GIFS
from .common import log_error, EM
from .embeds_etc import embed_neutral, embed_alert

logger = logging.getLogger(__name__)


class OrdinaryError(commands.CommandError):
    """Any error caused by a known reason"""

    def __init__(self, message):
        super().__init__(message)


class OrdinaryWarning(commands.CommandError):
    """Any warning caused by a known reason"""

    def __init__(self, message, ephemeral=False, delete_after=MISSING):
        super().__init__(message)
        self.ephemeral = ephemeral
        self.delete_after = delete_after


class HandleNotRated(OrdinaryWarning):
    def __init__(self, handle):
        super().__init__(f'User `{handle}` is not a rated user!')
        self.handle = handle


class NoHandleSet(OrdinaryWarning):
    def __init__(self, userid):
        super().__init__(f'No handle set for user <@{userid}>.')


class UnauthorizedInter(OrdinaryWarning):
    def __init__(self):
        super().__init__("You don't have permission to do that!", True)


class InvalidArgument(OrdinaryWarning):
    def __init__(self, arg):
        super().__init__(f"Invalid arg: `{arg}`")


async def bot_error_handler(inter: disnake.Interaction, exception: Exception):
    if getattr(exception, 'handled', False):
        return
    if isinstance(exception, commands.errors.CommandInvokeError):
        exception = exception.original
    if isinstance(exception, disnake.errors.NotFound) and exception.code == 10062:
        logger.warning(f"A request from {inter.author.name} was not responded to.")
    elif isinstance(exception, commands.CommandOnCooldown):
        delay = math.ceil(exception.retry_after)
        desc = f"**😅{EM}|{EM}**Slow down! Please wait for {delay}s and try again!"
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=delay)
    elif isinstance(exception, commands.errors.MemberNotFound):
        desc = f"**⚠️{EM}|{EM}**Member <@{exception.argument}> not found in this server!"
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=5)
    elif isinstance(exception, commands.errors.BotMissingPermissions):
        perms = [
            perm.replace('_', ' ').replace('guild', 'server').title()
            for perm in exception.missing_permissions
        ]
        fmt = disnake.utils.humanize_list(perms, "and")
        desc = (
            f"I don't have{EM}**{fmt}**{EM}permission(s) to do that!"
            "\nPlease provide me the needed permissions and try again!"
        )
        embed, avatar = embed_neutral(description=desc), inter.bot.user.display_avatar
        await inter.send(embed=embed.set_author(name='Missing Permissions', icon_url=avatar))
    elif isinstance(exception, OrdinaryError):
        await inter.send(embed=embed_alert(description=f"**⛔{EM}|{EM}**{exception}"))
    elif isinstance(exception, OrdinaryWarning):
        embed = embed_neutral(description=f"**⚠️{EM}|{EM}**{exception}")
        await inter.send(embed=embed, ephemeral=exception.ephemeral, delete_after=exception.delete_after)
    else:
        try:
            embed = embed_alert(
                description=f'**⛔{EM}|{EM}**Opps! Something went wrong!')
            embed.set_footer(text=(
                "Whatever happened, it was "
                "probably our fault. Please try again!"
            ))
            with open(FAIL_GIFS, 'r') as f:
                lines = f.readlines()
                embed.set_image(random.choice(lines))
            await inter.send(embed=embed)
        except Exception as e:
            log_error(logger, "Failed to send error message.", e)

        try:
            extra = {'jump_url': (await inter.original_response()).jump_url}
        except Exception:
            extra = None

        try:
            msg = f'Ignoring exception in command {
                inter.application_command.name}:'
        except Exception:
            msg = "Ignoring exception in a MessageInteraction:"

        log_error(logger, msg, exception, extra)
