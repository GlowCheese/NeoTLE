import logging
import functools
from collections import defaultdict


from database import gitgud
from lv0.embeds_etc import *
from lv0.error_handler import *
from database.cache import userdat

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
            try:
                userdat.get(userid=inter.author.id)
            except NoHandleSet:
                raise OrdinaryWarning(description=(
                    "You don't have your Codeforces handle set yet!"
                    "Please use `/handle identify` to identify yourself and try again!"
                ))
            await fun(self, inter, *args, **kwargs)
        return f
    return guard


#-------------------#
#    ADMIN CHECK    #
#-------------------#

def is_admin():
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
            desc="Administrator permission is required to use this command"
            await inter.send(embed=embed_alert(description=desc), ephemeral=True)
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
            userid = inter.author.id
            if not gitgud.has_user(userid):
                cfuser = userdat.get(userid=userid)
                rating = cfuser.opt_rating
                gitgud.new_user(userid, rating)
            await fun(self, inter, *args, **kwargs)
        return handle_check()(f)
    return guard


#------------------------#
#    DM CHANNEL CHECK    #
#------------------------#

def no_dm_channel():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            if not inter.guild:
                desc = "This command is not available in DMs!"
                raise OrdinaryWarning(description=desc)
            await fun(self, inter, *args, **kwargs)
        return f
    return guard


#-------------------------#
#    INTERACTION CHECK    #
#-------------------------#

def callback_handler():
    def guard(fun):
        @functools.wraps(fun)
        async def f(inter: disnake.Interaction, *args, **kwargs):
            try:
                await fun(inter, *args, **kwargs)
            except Exception as e:
                await bot_error_handler(inter, e)
        return f
    return guard

def interaction_check(old_inter: disnake.Interaction):
    def guard(fun):
        @functools.wraps(fun)
        async def f(new_inter: disnake.Interaction, *args, **kwargs):
            if old_inter.author.id != new_inter.author.id:
                raise UnauthorizedInteraction()
            else:
                await fun(new_inter, *args, **kwargs)
        return callback_handler()(f)
    return guard