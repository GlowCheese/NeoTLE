import logging
import functools
from db import userdb
from util.embeds import *
from collections import defaultdict
from util.cf_common import is_guild_owner_predicate
from disnake import ApplicationCommandInteraction as CommandInteraction

logger = logging.getLogger(__name__)

active_groups = defaultdict(set)

def user_guard(*, group, msg=None):
    active = active_groups[group]

    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: CommandInteraction, *args, **kwargs):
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
        async def f(self, inter: CommandInteraction, *args, **kwargs):
            invoker = inter.author.mention
            handle = userdb.fetch_handle(inter.author.id)
            if handle is None:
                await inter.send(embed = embed_neutral(f'No handle has been set for {invoker}.'))
                return

            await fun(self, inter, *args, **kwargs)

        return f

    return guard

def is_admin():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: CommandInteraction, *args, **kwargs):
            has_perm = await self.bot.is_owner(inter.author) \
                or inter.author.guild_permissions.administrator \
                or is_guild_owner_predicate(inter=inter)
            
            if not has_perm:
                message = "Sorry, you don\'t have `Administrator` permission."
                await inter.send(embed = embed_alert(message))
                return

            await fun(self, inter, *args, **kwargs)

        return f

    return guard