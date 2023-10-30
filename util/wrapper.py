import logging
import functools
from util.embeds import *
from util.cache import userdat
from util.database import gitguddb
from disnake.ext import commands
from util.errors import NoHandleSet
from collections import defaultdict
from util.cf_common import is_guild_owner_check

logger = logging.getLogger(__name__)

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

def handle_check():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            if not userdat.get(user_id=inter.author.id):
                raise NoHandleSet(inter.author)
            await fun(self, inter, *args, **kwargs)
        return f
    return guard

def is_admin(message: str = None):
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            if is_guild_owner_check(inter=inter) \
            or await self.bot.is_owner(inter.author) \
            or inter.author.guild_permissions.administrator:
                return await fun(self, inter, *args, **kwargs)
            embeds = [embed_alert(description="Sorry, this is an admin-only command 🤨")]
            embeds.append(disnake.Embed(description=message, color=0xffffff))
            await inter.send(embeds=embeds, ephemeral=True)
        return f
    return guard

def gitgud_register():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            user_id = inter.author.id
            if not gitguddb.get_info(user_id):
                cfuser = userdat.get(user_id=user_id)
                rating = cfuser.opt_rating
                gitguddb.new_user(user_id, rating)
            await fun(self, inter, *args, **kwargs)
        return handle_check()(f)
    return guard