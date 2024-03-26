import logging

from constants import *
from .embeds_etc import *
from disnake.ext import commands
from .common import log_error, EM

logger = logging.getLogger(__name__)


class OrdinaryError(commands.CommandError):
    """Any error caused by a known reason"""
    def __init__(self, message):
        super().__init__(message)

class OrdinaryWarning(commands.CommandError):
    """Any warning caused by a known reason"""
    def __init__(self, message):
        super().__init__(message)

class HandleNotFoundError(OrdinaryWarning):
    def __init__(self, handle):
        super().__init__(f'Handle `{handle}` not found on Codeforces')
        self.handle = handle

class ContestNotRatedError(OrdinaryWarning):
    def __init__(self, contest):
        super().__init__(f'Contest `{contest.name}` is not rated')
        self.contest = contest

class HandleNotPresentError(OrdinaryWarning):
    def __init__(self, contest, handle):
        super().__init__(f'Handle `{handle}` not present in contest `{contest.name}`')
        self.contest = contest
        self.handle = handle

class HandleNotRated(OrdinaryWarning):
    def __init__(self, handle):
        super().__init__(f'User `{handle}` is not a rated user on Codeforces')
        self.handle = handle

class NoHandleSet(OrdinaryWarning):
    def __init__(self, userid):
        super().__init__(f'No handle set for user <@{userid}>.')

class UnauthorizedInteraction(OrdinaryWarning):
    def __init__(self):
        super().__init__("You don't have permission to do that!")

class InvalidArgument(OrdinaryWarning):
    def __init__(self, arg):
        super().__init__(f'The argument passed is invalid: `{arg}`')


async def bot_error_handler(inter: disnake.Interaction, exception: Exception):
    if getattr(exception, 'handled', False):
        pass
    elif isinstance(exception, UnauthorizedInteraction):
        desc = f"**⚠️{EM}|{EM}**{exception}"
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=5)
    elif isinstance(exception, disnake.errors.NotFound) and exception.code == 10062:
        logger.warning(f"**⛔{EM}|{EM}**A request from {inter.author.name} was not responded to.")
    elif isinstance(exception, commands.CommandOnCooldown):
        desc = f"**⚠️{EM}|{EM}**Slow down! Please wait for {int(exception.retry_after)}s and try again!"
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=5)
    elif isinstance(exception, commands.errors.MemberNotFound):
        desc = f"**⚠️{EM}|{EM}**Member <@{exception.argument}> not found in this server!"
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=5)
    elif isinstance(exception, commands.errors.BotMissingPermissions):
        perms = [
            perm.replace('_', ' ').replace('guild', 'server').title()
            for perm in exception.missing_permissions
        ]
        fmt = disnake.utils.humanize_list(perms, "and")
        desc = f"**⚠️{EM}|{EM}**I don't have{EM}**{fmt}**{EM}permission(s) to do that!\n" \
                "Please provide me the needed permissions and try again!"
        embed, avatar = embed_neutral(description=desc), inter.bot.user.display_avatar
        await inter.send(embed=embed.set_author(name='Missing Permissions', icon_url=avatar))
    elif isinstance(exception, OrdinaryError):
        await inter.send(embed=embed_alert(description=f"**⛔{EM}|{EM}**{exception}"))
    elif isinstance(exception, OrdinaryWarning):
        await inter.send(embed=embed_neutral(description=f"**⚠️{EM}|{EM}**{exception}"))
    else:
        try:
            embed = embed_alert(description=f'**⛔{EM}|{EM}**Opps! Something went wrong!')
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
        except:
            extra = None

        try:
            msg = f'Ignoring exception in command {inter.application_command.name}:'
        except:
            msg = f'Ignoring exception in a MessageInteraction:'

        log_error(logger, msg, exception, extra)