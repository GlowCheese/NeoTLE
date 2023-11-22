import random
import disnake
import logging
import asyncio

from pathlib import Path
from disnake.ext import commands

# local imports
from util import clist_api
from core.constants import *
from util.error_handler import *
import core.font_loader as font_loader


""" ================================================== """
""" |                 BOT DEFINITION                 | """
""" ================================================== """

intents = disnake.Intents.default(); intents.members = True
bot = commands.AutoShardedInteractionBot(intents = intents)


""" ===================================================== """
""" |                 INITIALIZE THINGS                 | """
""" ===================================================== """

# logger
bot.load_extension('util.logger_etc')
logging.info("NeoTLE. Power. Unleashed.")

# database
import database.firebase as db
bot.load_extension('database.cachesys')
logging.info('Successfully connected to Google Firebase')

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
logging.info(f'Cogs loaded: {", ".join(bot.cogs)}')


""" =============================================== """
""" |                 BOT'S EVENT                 | """
""" =============================================== """

@bot.event
async def on_ready():
    clist_api.cache(forced=True)
    user_pairs = db.users.fetchall()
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
    logging.info('Deploying...')
    bot.run(BOT_TOKEN)