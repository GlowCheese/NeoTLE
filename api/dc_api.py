import disnake
import logging

from disnake.ext import tasks

from cfobjs import User
from database import users
from lv0.error_handler import NoHandleSet

from . import cf_dat


_data: dict[int, str] = {}
logger = logging.getLogger(__name__)


async def info(id: int) -> User:
    """
    Return a User object associated with user.id

    user.id not present -> raise NoHandleSet
    """
    h = await handle(id)
    return (await cf_dat.user.info([h]))[0]


async def id(handle: str) -> int | None:
    """
    Return user.id associated with handle
    """
    cf, = await cf_dat.user.info([handle])
    for id, handle in _data.items():
        if handle == cf.handle:
            return id


async def handle(id: int) -> str:
    """
    Return handle associated with user.id

    user.id not present -> raise NoHandleSet
    """
    if handle := _data.get(id):
        return handle
    raise NoHandleSet(id)


async def from_guild(guild: disnake.Guild):
    """
    Return a list of `(member, cfuser)` for all members in a guild
    """
    return [
        (member, await info(id))
        for id in _data
        if (member := guild.get_member(id))
    ]


async def add(id, handle):
    """
    Add a user to the database
    """
    await remove(id)
    _data[id] = handle
    users.set_handle(id, handle)


async def remove(id: int):
    """
    Remove a user from the database
    """
    if id not in _data:
        return
    handle = _data[id]
    _data.pop(id)
    users.remove_handle(handle)


@tasks.loop(count=1)
async def initialize():
    """
    Load all users from Firestore
    """
    handles = []
    for id, handle in users.fetchall():
        _data[id] = handle
        handles.append(handle)

    await cf_dat.user.update(handles)


initialize.start()
