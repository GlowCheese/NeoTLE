import logging
import asyncio
import disnake

from pathlib import Path

import constants

from lv0.common import bot
from lv0 import font_loader
from lv0.error_handler import bot_error_handler


""" ===================================================== """
""" |                 INITIALIZE THINGS                 | """
""" ===================================================== """

# extensions
bot.load_extension("lv0.bot_logger")
logging.info("NeoTLE. Power. Unleashed.")

# error handler
bot.add_listener(bot_error_handler, name="on_user_command_error")
bot.add_listener(bot_error_handler, name="on_slash_command_error")
bot.add_listener(bot_error_handler, name="on_message_command_error")

# download fonts
font_loader.maybe_download()


""" =================================================== """
""" |                 LOAD EXTENSIONS                 | """
""" =================================================== """

for cog_name in ["cogs", "duelings"]:
    cogs = [file.stem for file in Path(cog_name).glob("*.py")]
    for extension in cogs:
        bot.load_extension(f"{cog_name}.{extension}")


""" =============================================== """
""" |                 BOT'S EVENT                 | """
""" =============================================== """

activity = disnake.Activity(type=disnake.ActivityType.watching)


@bot.event
async def on_ready():
    if activity.name is not None:
        return
    activity.name = "/duel play"
    await bot.change_presence(activity=activity)


""" ========================================== """
""" |                 DEPLOY                 | """
""" ========================================== """

if constants.BOT_TOKEN is None:
    print("Token required")
    exit(0)
bot.run(constants.BOT_TOKEN)
