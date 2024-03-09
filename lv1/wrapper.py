import logging
import functools

from lv0.embeds_etc import *
from lv0.error_handler import *
from database.cache import userdat
from collections import defaultdict

logger = logging.getLogger(__name__)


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
