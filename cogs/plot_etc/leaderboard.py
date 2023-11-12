import logging

import disnake
import datetime as dt
from typing import List
from PIL import Image, ImageDraw, ImageFont

# local imports
from util import cf_api
from util.embeds_etc import *
import util.graph_common as gc
from util.common_utils import *
from database.cache import userdat
from util.cf_compos import Submission

logger = logging.getLogger(__name__)


def get_leaderboard_image(rows: List[tuple], font: ImageFont.FreeTypeFont) -> Image.Image:
    SMOKE_WHITE = (250, 250, 250)
    BLACK = (0, 0, 0)
    image = Image.new('RGB', (900, 450), color=SMOKE_WHITE)
    draw = ImageDraw.Draw(image)

    START_X, START_Y = 20, 20
    Y_INC = 32
    WIDTH_RANK = 64
    WIDTH_NAME = 340

    def draw_row(pos, handle, rating, points, color, y):
        x = START_X
        draw.text((x, y), pos, fill=color, font=font)
        x += WIDTH_RANK
        draw.text((x, y), handle, fill=color, font=font)
        x += WIDTH_NAME
        draw.text((x, y), rating, fill=color, font=font)
        x += WIDTH_NAME
        draw.text((x, y), points, fill=color, font=font)

    y = START_Y
    # draw header
    draw_row('#', 'Username', 'Problems (Rating)', 'Points', BLACK, y)
    y += int(Y_INC * 1.5)

    # trim name to fit in the column width
    def _trim(name):
        width = WIDTH_NAME - 10
        while font.getlength(name) > width:
            name = name[:-4] + '...'  # "…" is printed as floating dots
        return name

    for i, (handle, count, average, points) in enumerate(rows):
        handle = _trim(handle)
        color = get_rating_color(average).to_rgb()
        count = f"{count} ({average})"
        
        draw_row(str(i + 1), handle, count, str(points), color, y)
        if average and average >= 3000:  # nutella
            nutella_x = START_X + WIDTH_RANK
            draw.text((nutella_x, y), handle[0], fill=BLACK, font=font)

        y += Y_INC

    return image


async def fun(self, inter: disnake.ApplicationCommandInteraction):
    await inter.response.defer()

    cfusers = userdat.fetch_guild_users(guild=inter.guild)
    since = (dt.datetime.now() - dt.timedelta(days=7)).timestamp()

    CHUNK_SIZE = 100
    result: List[dict] = []
    for cfuser in cfusers:
        count = points = average = 0

        for start in range(1, 9999, CHUNK_SIZE):
            chunk = await cf_api.user.status(handle=cfuser.handle, from_=start, count=CHUNK_SIZE, silent=True)
            Submission.filter(chunk, verdict='OK', unique=True, rated=True, since=since)
            if not chunk: break

            count += len(chunk)
            average += sum(sub.problem.rating for sub in chunk)
            points += sum(sub.problem.rating//100-7 for sub in chunk)
            
        if count == 0: continue
        average = average // count // 100 * 100
        result.append((cfuser.handle, count, average, points))
    
    result.sort(key=lambda row: row[3], reverse=True)
    result = result[: min(10, len(result))]

    image = get_leaderboard_image(result, self.font)
    image = gc.image_to_file(image)
    embed = cf_color_embed()
    attach_image(embed, image)
    set_author_footer(embed, inter.author)

    msg = "Weekly Leaderboard"
    await inter.edit_original_message(msg, embed=embed, file=image)