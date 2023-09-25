import logging
import functools
from util.embeds import *
from util.cache import userdat
from util.database import gitgud
from disnake.ext import commands
from util.errors import NoHandleSet
from collections import defaultdict
from disnake import ApplicationCommandInteraction
from util.cf_common import is_guild_owner_predicate

logger = logging.getLogger(__name__)

active_groups = defaultdict(set)

def user_guard(*, group, msg=None):
    active = active_groups[group]

    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: ApplicationCommandInteraction, *args, **kwargs):
            user = inter.author.id
            if user in active:
                logger.info(f'{user} repeatedly calls {group} group')
                if msg is not None:
                    await inter.send(embed=embed_alert(msg), delete_after=7, ephemeral=True)
                return
            active.add(user)
            try:
                await fun(self, inter, *args, **kwargs)
            finally:
                active.remove(user)
        return f

    return guard

def handle_check():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: ApplicationCommandInteraction, *args, **kwargs):
            if not userdat.get(user_id=inter.author.id):
                raise NoHandleSet(inter.author)
            await fun(self, inter, *args, **kwargs)
        return f
    return guard

def is_guild_owner():
    return commands.check(is_guild_owner_predicate)

def is_admin(message: str = None):
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: ApplicationCommandInteraction, *args, **kwargs):
            has_perm = await self.bot.is_owner(inter.author) \
                or inter.author.guild_permissions.administrator \
                or is_guild_owner_predicate(inter=inter)
            
            if has_perm:
                await fun(self, inter, *args, **kwargs)
                return
            
            embeds = [embed_alert("Sorry, this is an admin-only command 🤨")]
            if message: embeds.append(disnake.Embed(description=message, color=0xffffff))

            await inter.send(embeds=embeds, ephemeral=True)
            return

        return f

    return guard

def gitgud_register():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: ApplicationCommandInteraction, *args, **kwargs):
            user_id = inter.author.id
            if not gitgud.registered(user_id):
                cfuser, = userdat.get(user_id=user_id)
                gitgud.new_user(user_id, cfuser.effective_rating - 200)
            await fun(self, inter, *args, **kwargs)
        return f
    return guard