import random
import disnake
import asyncio

from pathlib import Path
from lv0 import font_loader
from database import cachesys
from lv0.error_handler import *


""" =================================================== """
""" |                 BOT DECLARATION                 | """
""" =================================================== """

if BOT_TOKEN is None: print("Token required"); exit(0)
intents = disnake.Intents.default(); intents.members = True
bot = commands.AutoShardedInteractionBot(intents = intents)


""" ===================================================== """
""" |                 INITIALIZE THINGS                 | """
""" ===================================================== """

# logger
bot.load_extension("lv0.bot_logger")
logging.info("NeoTLE. Power. Unleashed.")

# database
cachesys.start_caching()
from database import users

# error handler
bot.add_listener(bot_error_handler, name="on_user_command_error")
bot.add_listener(bot_error_handler, name="on_slash_command_error")
bot.add_listener(bot_error_handler, name="on_message_command_error")

# download fonts
font_loader.maybe_download()


""" =================================================== """
""" |                 LOAD EXTENSIONS                 | """
""" =================================================== """

bot.load_extension(f"database.top")
cogs = [file.stem for file in Path("cogs").glob("*.py")]
for extension in cogs: bot.load_extension(f"cogs.{extension}")


""" =============================================== """
""" |                 BOT'S EVENT                 | """
""" =============================================== """

activity = disnake.Activity(type=disnake.ActivityType.watching)

@bot.event
async def on_ready():
    while cachesys.userdat._forced: await asyncio.sleep(1)
    while True:
        users = 100 * int((len(cachesys.userdat._users) - 1) / 100 + 1)
        guilds = 100 * int((len(bot.guilds) - 1) / 100 + 1)
        activity.name = f"{guilds} servers and {users} users"
        await bot.change_presence(activity=activity)
        await asyncio.sleep(180)


""" ========================================== """
""" |                 DEPLOY                 | """
""" ========================================== """

bot.run(BOT_TOKEN)