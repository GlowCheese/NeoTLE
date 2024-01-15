import random
import disnake
import logging
import asyncio

from pathlib import Path
from disnake.ext import commands

from lv0.constants import *
from lv0 import font_loader
from lv0.error_handler import *

from lv1 import clist_api
from database import cachesys


""" =================================================== """
""" |                 BOT DECLARATION                 | """
""" =================================================== """

if BOT_TOKEN is None: print('Token required'); exit(0)
intents = disnake.Intents.default(); intents.members = True
bot = commands.AutoShardedInteractionBot(intents = intents)


""" ===================================================== """
""" |                 INITIALIZE THINGS                 | """
""" ===================================================== """

# logger
bot.load_extension('lv0.bot_logger')
logging.info("NeoTLE. Power. Unleashed.")

# database
clist_api.start_caching()
cachesys.start_caching()
import database.firebase as db

# error handler
bot.add_listener(bot_error_handler, name='on_user_command_error')
bot.add_listener(bot_error_handler, name='on_slash_command_error')
bot.add_listener(bot_error_handler, name='on_message_command_error')

# download fonts
font_loader.maybe_download()


""" =================================================== """
""" |                 LOAD EXTENSIONS                 | """
""" =================================================== """

cogs = [file.stem for file in Path('cogs').glob('*.py')]
for extension in cogs: bot.load_extension(f'cogs.{extension}')


""" =============================================== """
""" |                 BOT'S EVENT                 | """
""" =============================================== """

@bot.event
async def on_ready():
    user_pairs = db.users.fetchall()
    while True:
        userid, _ = random.choice(user_pairs)
        user = await bot.fetch_user(userid)
        await bot.change_presence(activity=
            disnake.Game(f"{user.name} orz"))
        await asyncio.sleep(180)


""" ========================================== """
""" |                 DEPLOY                 | """
""" ========================================== """

bot.run(BOT_TOKEN)