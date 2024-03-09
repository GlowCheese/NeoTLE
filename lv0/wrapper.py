import disnake
import functools
from .error_handler import *


#-------------------------#
#    INTERACTION CHECK    #
#-------------------------#

def callback_handler(fun):
    @functools.wraps(fun)
    async def f(inter: disnake.Interaction, *args, **kwargs):
        try:
            await fun(inter, *args, **kwargs)
        except Exception as e:
            await bot_error_handler(inter, e)
    return f

def interaction_check(author_id: int):
    def guard(fun):
        @functools.wraps(fun)
        async def f(new_inter: disnake.Interaction, *args, **kwargs):
            if author_id != new_inter.author.id:
                raise UnauthorizedInteraction()
            else:
                await fun(new_inter, *args, **kwargs)
        return callback_handler(f)
    return guard