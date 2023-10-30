import random
import disnake
import logging
import asyncio

from constants import *
from pathlib import Path
import util.database as db
from util.database import users 
from disnake.ext import commands
from util import font_downloader
from util.errors import bot_error_handler



""" ================================================== """
""" |                 BOT DEFINITION                 | """
""" ================================================== """

intents = disnake.Intents.default()
intents.members = True
bot = commands.AutoShardedInteractionBot(intents = intents)



""" ===================================================== """
""" |                 INITIALIZE THINGS                 | """
""" ===================================================== """

# logger
bot.load_extension('util.loggr')
logging.info('The King has awoken!')

# database
db.init()
bot.load_extension('util.cachesys')

# error handler
bot.add_listener(bot_error_handler, name='on_user_command_error')
bot.add_listener(bot_error_handler, name='on_slash_command_error')
bot.add_listener(bot_error_handler, name='on_message_command_error')

# download fonts
font_downloader.maybe_download()



""" =================================================== """
""" |                 LOAD EXTENSIONS                 | """
""" =================================================== """

cogs = [file.stem for file in Path('cogs').glob('*.py')]
for extension in cogs: bot.load_extension(f'cogs.{extension}')
logging.info(f'Cogs loaded: {", ".join(bot.cogs)}')



""" =============================================== """
""" |                 BOT'S EVENT                 | """
""" =============================================== """
@bot.event
async def on_ready():
    user_pairs = users.fetchall()
    while True:
        userid, _ = random.choice(user_pairs)
        user = await bot.fetch_user(userid)
        await bot.change_presence(activity=
            disnake.Game(f"{user.name} orz"))
        await asyncio.sleep(180)

@bot.event  
async def on_message(message: disnake.Message):
    if message.author != bot.user and message.content: logging.info(
        f"Message from {message.author.name}: {message.content}"
    )



""" ========================================== """
""" |                 DEPLOY                 | """
""" ========================================== """

if BOT_TOKEN is None:
    logging.error('Token required')
else:
    bot.run(BOT_TOKEN)