import asyncio
import logging
import disnake
import functools

from disnake.ext import commands

logger = logging.getLogger(__name__)


def chunkify(sequence: list[any], chunk_size: int) -> list[list[any]]:
    """Utility method to split a sequence into fixed size chunks."""
    return [sequence[i: i + chunk_size] for i in range(0, len(sequence), chunk_size)]

def maketable(titles: list[str], matrix: list[list[str]],
              header_style: str, body_style: str) -> str:
    
    N, M = len(matrix), len(matrix[0])
    maxlen = [max(len(matrix[i][j]) for i in range(N)) for j in range(M)]
    maxlen = [max(len(titles[i]), maxlen[i]) for i in range(M)]

    def makeline(line: list[str], align: str) -> str:
        result: str = ""
        for i, x in enumerate(line):
            result += f"{x:{align[i]}{maxlen[i]}}  "
        return result + "\n"

    result = makeline(titles, header_style)
    result += makeline(['-' * x for x in maxlen], body_style)
    for entry in matrix: result += makeline(entry, body_style)  

    return result

def tableblock(titles: list, matrix: list[list],
               header_style: str, body_style: str = None) -> str:
    """Utility method to create a table block."""
    body_style = body_style or header_style
    titles = [str(x) for x in titles]
    matrix = [[str(x) for x in row] for row in matrix]
    return f"```yaml\n{maketable(titles, matrix, header_style, body_style)}```"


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
    pages: list[disnake.Embed],
    bot: commands.AutoShardedInteractionBot,
    extras: list[disnake.Embed] = []
):
    size = len(pages)
    current_index: int = 1

    async def show_page(index: int):
        nonlocal current_index
        current_index = index

        embed = pages[current_index - 1]
        await message.edit(embeds=extras + [embed])

    # pagify embeds
    em = '\N{EN SPACE}'
    for i, embed in enumerate(pages):
        text=f"Page {i+1} / {size}"
        if embed.footer.text:
            text += f"{em}|{em}{embed.footer.text}"
        icon = embed.footer.icon_url
        embed.set_footer(text=text, icon_url=icon)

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
    
    try:
        # add reaction to message
        for react in reaction_map.keys():
            await message.add_reaction(react)
    except disnake.Forbidden:
        return

    # check valid reaction
    def check(reaction, member) -> bool:
        return member.id == author.id \
        and reaction.emoji in reaction_map \
        and reaction.message.id == message.id
    
    async def reaction_task():
        while True:
            try:
                reaction, member = await bot.wait_for('reaction_add', timeout=180, check=check)
                await reaction_map[reaction.emoji]()
                try:
                    await reaction.remove(member)
                except disnake.Forbidden:
                    pass
            except asyncio.TimeoutError:
                try:
                    await message.clear_reactions()
                except disnake.Forbidden:
                    pass
                break

    # Create the task
    task = asyncio.create_task(reaction_task())