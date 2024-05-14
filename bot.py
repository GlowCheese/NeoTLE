import logging
import asyncio
import disnake

from pathlib import Path
from disnake.ext import commands

import constants

from lv0 import font_loader
from lv0.error_handler import bot_error_handler

""" =================================================== """
""" |                 BOT DECLARATION                 | """
""" =================================================== """

if constants.BOT_TOKEN is None:
    print("Token required")
    exit(0)
intents = disnake.Intents.default()
intents.members = True
bot = commands.AutoShardedInteractionBot(intents=intents)


""" ===================================================== """
""" |                 INITIALIZE THINGS                 | """
""" ===================================================== """

# logger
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

cogs = [file.stem for file in Path("cogs").glob("*.py")]
for extension in cogs:
    bot.load_extension(f"cogs.{extension}")


""" =============================================== """
""" |                 BOT'S EVENT                 | """
""" =============================================== """

activity = disnake.Activity(type=disnake.ActivityType.watching)


@bot.event
async def on_ready():
    if activity.name is not None:
        return
    while True:
        guilds = 10 * int((len(bot.guilds) - 1) / 10 + 1)
        activity.name = f"{guilds} servers 🔥"
        await bot.change_presence(activity=activity)
        await asyncio.sleep(180)


""" ========================================== """
""" |                 DEPLOY                 | """
""" ========================================== """

bot.run(constants.BOT_TOKEN)
