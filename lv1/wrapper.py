import disnake
import logging
import functools

from collections import defaultdict

from lv0.common import EM, bot
from lv0.embeds_etc import embed_alert, embed_neutral
from lv0.error_handler import bot_error_handler, UnauthorizedInter, OrdinaryWarning

logger = logging.getLogger(__name__)


# ---------------- #
#    USER GUARD    #
# ---------------- #

_active_groups = defaultdict(set)


def user_guard(*, group: str, msg: str = None):
    active = _active_groups[group]

    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter, *args, **kwargs):
            userid = inter.author.id
            if userid in active:
                if msg: 
                    raise OrdinaryWarning(msg)
                else:
                    return
            active.add(userid)
            try:
                await fun(self, inter, *args, **kwargs)
            finally:
                active.remove(userid)
        return f
    return guard


# ----------------------- #
#    INTERACTION CHECK    #
# ----------------------- #

def on_button_handler(fun):
    @functools.wraps(fun)
    async def f(self, inter: disnake.Interaction, *args, **kwargs):
        try:
            await fun(self, inter, *args, **kwargs)
        except Exception as e:
            await bot_error_handler(inter, e)
    return f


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
            raise UnauthorizedInter()
        return callback_handler(f)
    return guard


# ---------------------- #
#    DM CHANNEL CHECK    #
# ---------------------- #

def no_dm_channel(fun):
    @functools.wraps(fun)
    async def f(self, inter, *args, **kwargs):
        if not inter.guild:
            raise OrdinaryWarning(
                "This command is "
                "not available in DMs!"
            )
        await fun(self, inter, *args, **kwargs)
    return f


# ----------------- #
#    ADMIN CHECK    #
# ----------------- #

def is_administrator(fun):
    @functools.wraps(fun)
    async def f(self, inter, *args, **kwargs):
        if (
            (inter.guild is not None and inter.guild.owner_id == inter.author.id)
            or await bot.is_owner(inter.author)
            or inter.author.guild_permissions.administrator
        ):
            return await fun(self, inter, *args, **kwargs)
        raise OrdinaryWarning(
            "You must have `Administrator` "
            "permission to use this command!"
        )
    return no_dm_channel(f)


# ----------------- #
#    OWNER CHECK    #
# ----------------- #

def is_owner(message: str = None):
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter, *args, **kwargs):
            if await bot.is_owner(inter.author):
                return await fun(self, inter, *args, **kwargs)
            desc = f"**⚠️{EM}|{EM}**This command is owner-only!"
            embeds = [embed_alert(description=desc)]

            nonlocal message
            if message:
                message = f"**ℹ️{EM}|{EM}**{message}"
                embeds.append(embed_neutral(description=message))
            await inter.send(embeds=embeds, ephemeral=True)
        return f
    return guard
