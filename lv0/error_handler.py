import logging

from .constants import *
from .embeds_etc import *
from disnake.ext import commands

logger = logging.getLogger(__name__)
_api_map = {'cf': 'Codeforces API', 'clist': 'Clist API'}


class OrdinaryError(commands.CommandError):
    """Any error caused by a known reason"""
    def __init__(self, message):
        super().__init__(message)

class TrueApiError(OrdinaryError):
    """An error originating from a valid response of the API."""
    def __init__(self, comment, message=None):
        super().__init__(message)
        self.comment = comment

class ApiClientError(OrdinaryError):
    """An error caused by a request to the API failing."""
    def __init__(self, resource: str):
        resource = _api_map[resource]
        super().__init__(f'Error connecting to {resource}')

class CallLimitError(TrueApiError):
    def __init__(self, resource: str, comment=None):
        resource = _api_map[resource]
        super().__init__(comment, f'{resource} call limit exceeded')

class HandleNotFoundError(OrdinaryError):
    def __init__(self, handle):
        super().__init__(f'Handle `{handle}` not found on Codeforces')
        self.handle = handle

class ContestNotFoundError(TrueApiError):
    def __init__(self, comment, contest_id):
        super().__init__(comment, f'Contest with ID `{contest_id}` not found on Codeforces')

class RatingChangesUnavailable(TrueApiError):
    def __init__(self, comment, contest_id):
        super().__init__(comment, f'Rating changes for contest `{contest_id}` are not available')

class ContestNotRatedError(OrdinaryError):
    def __init__(self, contest):
        super().__init__(f'Contest `{contest.name}` is not rated')
        self.contest = contest

class HandleNotPresentError(OrdinaryError):
    def __init__(self, contest, handle):
        super().__init__(f'Handle `{handle}` not present in contest `{contest.name}`')
        self.contest = contest
        self.handle = handle

class HandleInvalidError(TrueApiError):
    def __init__(self, comment, handle):
        super().__init__(comment, f'`{handle}` is not a valid CodeForces handle')
        self.handle = handle

class HandleNotRated(OrdinaryError):
    def __init__(self, handle):
        super().__init__(f'User `{handle}` is not a rated user on Codeforces')
        self.handle = handle

class NoHandleSet(OrdinaryError):
    def __init__(self, userid):
        super().__init__(f'No handle set for user <@{userid}>')

class UnauthorizedInteraction(OrdinaryError):
    def __init__(self, message=None):
        if message: super().__init__(message)
        else: super().__init__("Hey, don't press this button!")


async def bot_error_handler(inter: disnake.Interaction, exception: Exception):
    if getattr(exception, 'handled', False):
        pass
    elif isinstance(exception, UnauthorizedInteraction):
        desc = str(exception)
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=5)
    elif isinstance(exception, disnake.errors.NotFound) and exception.code == 10062:
        logger.warning(f"A request from {inter.author.name} was not responded to.")
    elif isinstance(exception, commands.CommandOnCooldown):
        desc = f"Slow down! Please wait for {int(exception.retry_after)}s and try again!"
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=5)
    elif isinstance(exception, commands.errors.BotMissingPermissions):
        perms = [
            perm.replace('_', ' ').replace('guild', 'server').title()
            for perm in exception.missing_permissions
        ]
        fmt = disnake.utils.humanize_list(perms, "and")
        desc = f"I don't have **{fmt}** permission(s) to do that!\n" \
                "Please try reinviting me to the server and try again!"
        embed, avatar = embed_alert(description=desc), inter.bot.user.display_avatar
        await inter.send(embed=embed.set_author(name='Missing Permissions', icon_url=avatar))
    elif isinstance(exception, OrdinaryError):
        await inter.send(embed=embed_alert(description=exception))
    else:
        embed = embed_alert(description='Opps! Something went wrong!')
        embed.set_footer(text='Whatever happened, it was probably our fault. Please try again!')
        with open(FAIL_GIFS, 'r') as f:
            lines = f.readlines()
            embed.set_image(random.choice(lines))
        await inter.send(embed=embed)

        extra = {'jump_url': (await inter.original_message()).jump_url}
        msg = f'Ignoring exception in command {inter.application_command.name}:'
        exc_info = type(exception), exception, exception.__traceback__
        logger.exception(msg, exc_info=exc_info, extra=extra)