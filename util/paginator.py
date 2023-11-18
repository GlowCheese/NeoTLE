import asyncio
import logging
import disnake
import functools

from typing import List
from disnake.ext import commands

logger = logging.getLogger(__name__)



def chunkify(sequence: List[any], chunk_size: int) -> List[List[any]]:
    """Utility method to split a sequence into fixed size chunks."""
    return [sequence[i: i + chunk_size] for i in range(0, len(sequence), chunk_size)]

def maketable(titles: List[str], matrix: List[List[str]], align: str = None) -> str:
    N, M = len(matrix), len(matrix[0])
    maxlen = [max(len(matrix[i][j]) for i in range(N)) for j in range(M)]
    maxlen = [max(len(titles[i]), maxlen[i]) for i in range(M)]

    def makeline(line: List[str]) -> str:
        ans: str = ""
        for i, x in enumerate(line):
            spaces = maxlen[i] - len(x)
            if   align[i] == '<': ans += f"{x}{' ' * spaces}  "
            elif align[i] == '>': ans += f"{' ' * spaces}{x}  "
        return ans + "\n"

    ans = makeline(titles)
    ans += makeline(['-' * x for x in maxlen])
    for entry in matrix: ans += makeline(entry)  

    return ans

def tableblock(titles: List[str], matrix: List[List[str]], align: str = None) -> str:
    """Utility method to create a table block."""
    return f"```\n{maketable(titles, matrix, align)}```"


_REACT_FIRST = '\N{BLACK LEFT-POINTING DOUBLE TRIANGLE WITH VERTICAL BAR}'
_REACT_PREV = '\N{BLACK LEFT-POINTING TRIANGLE}'
_REACT_NEXT = '\N{BLACK RIGHT-POINTING TRIANGLE}'
_REACT_LAST = '\N{BLACK RIGHT-POINTING DOUBLE TRIANGLE WITH VERTICAL BAR}'



""" ================================================= """
""" |                 MAIN FUNCTION                 | """
""" ================================================= """

async def paginate(
    author: disnake.Member,
    message: disnake.Message,
    pages: List[disnake.Embed],
    bot: commands.AutoShardedInteractionBot
):
    size = len(pages)
    current_index: int = 1

    async def show_page(index: int):
        nonlocal current_index
        current_index = index

        embed = pages[current_index - 1]
        await message.edit(embed=embed)

    # pagify embeds
    for i, embed in enumerate(pages):
        text=f"Page {i+1} / {size}"
        embed.set_footer(text=text)

    # send message/reactions
    await show_page(1)
    if size == 1: return

    # if only 1 page appears
    # skip reaction paging

    async def show_prev():
        if current_index == 1: return
        await show_page(current_index - 1)

    async def show_next():
        if current_index == size: return
        await show_page(current_index + 1)

    reaction_map = {
        _REACT_FIRST: functools.partial(show_page, 1),
        _REACT_PREV: show_prev,
        _REACT_NEXT: show_next,
        _REACT_LAST: functools.partial(show_page, len(pages))
    }
    
    # add reaction to message
    for react in reaction_map.keys():
        await message.add_reaction(react)

    # check valid reaction
    def check(reaction, member) -> bool:
        return member.id == author.id \
        and reaction.emoji in reaction_map \
        and reaction.message.id == message.id
    
    async def reaction_task():
        while True:
            try:
                reaction, member = await bot.wait_for('reaction_add', timeout=180, check=check)
                await reaction.remove(member)
                await reaction_map[reaction.emoji]()
            except asyncio.TimeoutError:
                await message.clear_reactions()
                break

    # Create the task
    task = asyncio.create_task(reaction_task())