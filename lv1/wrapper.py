import logging
import functools
from collections import defaultdict

from lv0.embeds_etc import *
from lv0.error_handler import *

logger = logging.getLogger(__name__)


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


#------------------#
#    USER GUARD    #
#------------------#

active_groups = defaultdict(set)

def user_guard(*, group, msg=None):
    active = active_groups[group]
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            userid = inter.author.id
            if userid in active:
                if msg is not None:
                    await inter.send(embed=embed_alert(description=msg), delete_after=7, ephemeral=True)
                return
            active.add(userid)
            try:
                await fun(self, inter, *args, **kwargs)
            finally:
                active.remove(userid)
        return f
    return guard


#--------------------#
#    HANDLE CHECK    #
#--------------------#

from database.cache import userdat
def handle_check(fun):
    @functools.wraps(fun)
    async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
        try:
            userdat.get(userid=inter.author.id)
        except NoHandleSet:
            raise OrdinaryWarning(
                "You don't have your Codeforces handle set yet!\n"
                "Please use `/handle identify` to identify yourself and try again!"
            )
        await fun(self, inter, *args, **kwargs)
    return f


#-------------------#
#    ADMIN CHECK    #
#-------------------#

def is_admin(fun):
    @functools.wraps(fun)
    async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
        if (
            (
                inter.guild is not None
                and inter.guild.owner_id == inter.author.id
            )
            or await self.bot.is_owner(inter.author)
            or inter.author.guild_permissions.administrator
        ):
            return await fun(self, inter, *args, **kwargs)
        desc="You must be an `Administrator` to use this command!"
        await inter.send(embed=embed_alert(description=desc), ephemeral=True)
    return f


#-------------------#
#    OWNER CHECK    #
#-------------------#

def is_owner(message: str = None):
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            if await self.bot.is_owner(inter.author):
                return await fun(self, inter, *args, **kwargs)
            desc = "You must be my owner to use this command 🤨"
            embeds = [embed_alert(description=desc)]
            if message: embeds.append(embed_neutral(description=message))
            await inter.send(embeds=embeds, ephemeral=True)
        return f
    return guard


#------------------------#
#    DM CHANNEL CHECK    #
#------------------------#

def no_dm_channel(fun):
    @functools.wraps(fun)
    async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
        if not inter.guild:
            raise OrdinaryWarning(
                "This command is not available in DMs!"
            )
        await fun(self, inter, *args, **kwargs)
    return f
