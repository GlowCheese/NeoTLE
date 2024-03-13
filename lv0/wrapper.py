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

def interaction_check(author_id: int, *args):
    authors = (author_id,) + args
    def guard(fun):
        @functools.wraps(fun)
        async def f(new_inter: disnake.Interaction, *args, **kwargs):
            for author_id in authors:
                if author_id == new_inter.author.id:
                    return await fun(new_inter, *args, **kwargs)
            raise UnauthorizedInteraction()
        return callback_handler(f)
    return guard