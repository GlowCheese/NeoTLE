import logging
from disnake.ext import commands

# local imports
from util.embeds_etc import *

logger = logging.getLogger(__name__)

class OrdinaryError(commands.CommandError):
    """Any error caused by a known reason"""
    def __init__(self, message):
        super().__init__(message)

class TrueApiError(OrdinaryError):
    """An error originating from a valid response of the API."""
    def __init__(self, comment, message=None):
        super().__init__(message)
        self.comment = comment

class CfClientError(OrdinaryError):
    """An error caused by a request to the API failing."""
    def __init__(self):
        super().__init__('Error connecting to Codeforces API')

class ClistClientError(OrdinaryError):
    """An error caused by a request to the API failing."""
    def __init__(self):
        super().__init__('Error connecting to Clist API')

class CallLimitExceededError(TrueApiError):
    def __init__(self, comment):
        super().__init__(comment, 'Codeforces API call limit exceeded')

class HandleNotFoundError(TrueApiError):
    def __init__(self, comment, handle):
        super().__init__(comment, f'Handle `{handle}` not found on Codeforces')
        self.handle = handle

class ContestNotFoundError(TrueApiError):
    def __init__(self, comment, contest_id):
        super().__init__(comment, f'Contest with ID `{contest_id}` not found on Codeforces')

class RatingChangesUnavailable(TrueApiError):
    def __init__(self, comment, contest_id):
        super().__init__(comment, f'Rating changes for contest `{contest_id}` are not available')

class HandleInvalidError(TrueApiError):
    def __init__(self, comment, handle):
        super().__init__(comment, f'`{handle}` is not a valid CodeForces handle')
        self.handle = handle

class HandleNotRated(OrdinaryError):
    def __init__(self, handle):
        super().__init__(f'User `{handle}` is not a rated user on Codeforces')
        self.handle = handle

class HandleAlreadyTaken(OrdinaryError):
    def __init__(self, user_id: int):
        super().__init__(f'This handle is already taken by <@{user_id}>')

class NoHandleSet(OrdinaryError):
    def __init__(self, author):
        super().__init__(f'No handle set for user {author.mention}')

class UnauthorizedInteraction(OrdinaryError):
    def __init__(self, message=None):
        if message: super().__init__(message)
        else: super().__init__("Hey, don't press this button!")

async def bot_error_handler(inter: disnake.Interaction, exception: Exception):
    if getattr(exception, 'handled', False):
        # Errors already handled in cogs should have .handled = True
        return
    
    elif isinstance(exception, UnauthorizedInteraction):
        desc = str(exception)
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=5)
    elif isinstance(exception, OrdinaryError):
        await inter.send(embed=embed_alert(description=str(exception)))
    elif isinstance(exception, disnake.errors.NotFound) and exception.code == 10062:
        logger.warning(f"A request from {inter.author.name} was not responded to.")
    elif isinstance(exception, commands.CommandOnCooldown):
        desc = f"Slow down! Please wait for {int(exception.retry_after)}s and try again!"
        await inter.send(embed=embed_alert(description=desc), ephemeral=True, delete_after=5)
    else:
        await inter.send(embed=embed_alert(description='Unexpected error!?'))

        extra = {'jump_url': (await inter.original_message()).jump_url}
        msg = f'Ignoring exception in command {inter.application_command.name}:'
        exc_info = type(exception), exception, exception.__traceback__
        logger.exception(msg, exc_info=exc_info, extra=extra)