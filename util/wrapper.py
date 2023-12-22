import logging
import functools
from disnake.ext import commands
from collections import defaultdict

# local imports
from util.embeds_etc import *
from util.error_handler import *
from database.cache import userdat
from database.firebase import gitgud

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

def handle_check():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            if not userdat.get(user_id=inter.author.id):
                raise NoHandleSet(inter.author)
            await fun(self, inter, *args, **kwargs)
        return f
    return guard


#-------------------#
#    ADMIN CHECK    #
#-------------------#

def is_admin(message: str = None):
    def guard(fun):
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
            embeds = [embed_alert(description="Administrator permission is required to use this command")]
            if message: embeds.append(embed_white(description=message))
            await inter.send(embeds=embeds, ephemeral=True)
        return f
    return guard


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
            if message: embeds.append(embed_white(description=message))
            await inter.send(embeds=embeds, ephemeral=True)
        return f
    return guard


#--------------------#
#    GITGUD CHECK    #
#--------------------#

def gitgud_register():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            user_id = inter.author.id
            if not gitgud.get_info(user_id):
                cfuser = userdat.get(user_id=user_id)
                rating = cfuser.opt_rating
                gitgud.new_user(user_id, rating)
            await fun(self, inter, *args, **kwargs)
        return handle_check()(f)
    return guard


#-------------------------#
#    INTERACTION CHECK    #
#-------------------------#

# IMPORTANT: it is not recommended to use this
# decorator for any functions besides callback ones
def interaction_check(old_inter: disnake.Interaction, message: str | None = None):
    def guard(fun):
        @functools.wraps(fun)
        async def f(new_inter: disnake.Interaction, *args, **kwargs):
            if old_inter.author.id != new_inter.author.id:
                e = UnauthorizedInteraction(message)
                await bot_error_handler(new_inter, e)
            else:
                await fun(new_inter, *args, **kwargs)
        return f
    return guard