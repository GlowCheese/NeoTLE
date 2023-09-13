import asyncio
import logging
import disnake
import functools
from disnake.ext import commands
from disnake import ApplicationCommandInteraction as CommandInteraction

logger = logging.getLogger(__name__)

def chunkify(sequence: list[any], chunk_size: int) -> list[list]:
    """Utility method to split a sequence into fixed size chunks."""
    return [sequence[i: i + chunk_size] for i in range(0, len(sequence), chunk_size)]

def maketable(matrix: list[list[str]], align: str = None) -> str:
    N, M = len(matrix), len(matrix[0])
    maxlen = [max(len(matrix[i][j]) for i in range(N)) for j in range(M)]

    def makeline(line: list[str]) -> str:
        ans: str = ""
        for i, x in enumerate(line):
            if   align[i] == '<': ans += f"{x}{' ' * (maxlen[i] - len(x))} "
            elif align[i] == '>': ans += f"{' ' * (maxlen[i] - len(x))}{x} "
        return ans + "\n"

    line = ['-' * x for x in maxlen]    
    ans: str = makeline(matrix[0]) + makeline(line)
    for entry in matrix[1:]: ans += makeline(entry)  

    return ans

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
    title: str,
    pages: list[disnake.Embed],
    bot: commands.AutoShardedInteractionBot,
    *,
    wait_time: int,
    page_num: bool = True
):
    current_index: int = 1

    async def show_page(index: int):
        nonlocal current_index
        current_index = index

        embed = pages[current_index - 1]
        await message.edit(embed=embed)

    async def show_prev():
        if current_index == 1: return
        await show_page(current_index - 1)

    async def show_next():
        if current_index == len(pages): return
        await show_page(current_index + 1)

    reaction_map = {
        _REACT_FIRST: functools.partial(show_page, 1),
        _REACT_PREV: show_prev,
        _REACT_NEXT: show_next,
        _REACT_LAST: functools.partial(show_page, len(pages))
    }

    # pagify embeds
    if page_num:
        for i, embed in enumerate(pages):
            embed.set_footer(text=f"Page {i+1} / {len(pages)}")

    # send message/reactions
    await message.edit(content=title)
    await show_page(1)
    for react in reaction_map.keys():
        await message.add_reaction(react)

    def check(reaction, user) -> bool:
        check1: bool = (user.id == author.id)
        check2: bool = (reaction.message.id == message.id)
        check3: bool = (reaction.emoji in reaction_map)
        return (check1 and check2 and check3)
    
    while True:
        try:
            reaction, user = await bot.wait_for('reaction_add', timeout=wait_time, check=check)
            await reaction.remove(user)
            await reaction_map[reaction.emoji]()
        except asyncio.TimeoutError:
            await message.clear_reactions()
            break