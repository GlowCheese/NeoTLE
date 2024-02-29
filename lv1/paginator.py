import logging
import disnake
from .wrapper import interaction_check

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


""" ================================================= """
""" |                 MAIN FUNCTION                 | """
""" ================================================= """

async def paginate(
    author: disnake.Member,
    message: disnake.Message,
    pages: list[disnake.Embed],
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

    @interaction_check(author.id)
    async def show_first(_):
        await _.response.defer()
        await show_page(1)

    @interaction_check(author.id)
    async def show_last(_):
        await _.response.defer()
        await show_page(size)

    @interaction_check(author.id)
    async def show_prev(_):
        await _.response.defer()
        if current_index == 1: return
        await show_page(current_index - 1)

    @interaction_check(author.id)
    async def show_next(_):
        await _.response.defer()
        if current_index == size: return
        await show_page(current_index + 1)

    view = disnake.ui.View()

    button_first = disnake.ui.Button(emoji="⏮️")
    button_first.callback = show_first
    view.add_item(button_first)

    button_prev = disnake.ui.Button(emoji="⏪")
    button_prev.callback = show_prev
    view.add_item(button_prev)

    button_next = disnake.ui.Button(emoji="⏩")
    button_next.callback = show_next
    view.add_item(button_next)

    button_last = disnake.ui.Button(emoji="⏭️")
    button_last.callback = show_last
    view.add_item(button_last)

    async def on_timeout():
        view.clear_items()
        try:
            await message.edit(view=view)
        except:
            pass
    view.on_timeout = on_timeout
    
    await message.edit(view=view)