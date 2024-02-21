import random
import disnake
import logging
import asyncio

from pathlib import Path
from lv0 import font_loader
from database import cachesys
from lv0.error_handler import *
from disnake.ext import commands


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
cachesys.start_caching()
from database import users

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
    while cachesys.userdat._forced:
        await asyncio.sleep(1)
    userids = [x[0] for x in cachesys.userdat._users]
        
    while True:
        userid = random.choice(userids)
        user = await bot.getch_user(userid)
        await bot.change_presence(activity=
            disnake.Game(f"{user.name} orz"))
        await asyncio.sleep(180)


""" ========================================== """
""" |                 DEPLOY                 | """
""" ========================================== """

bot.run(BOT_TOKEN)