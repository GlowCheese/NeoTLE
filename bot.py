import asyncio
import disnake
import logging

from db import initdb
from constants import *
from pathlib import Path
from disnake.ext import commands
from util.errors import bot_error_handler

# bot definition
intents = disnake.Intents.default()
intents.members = True
bot = commands.AutoShardedInteractionBot(intents = intents)

# initialize logger
bot.load_extension('util.loggr')
logging.info('The King has awoken!')

# initialize database
initdb.setup()
from db import userdb, cachedb

# link events
@bot.event
async def on_ready():
    await asyncio.create_task(cachedb.renew_database())
@bot.event
async def on_message(message):
    if isinstance(message.channel, disnake.DMChannel) and message.author != bot.user:
        logging.log(level=100, msg=f"{message.author} sent you a message: {message.content}")
bot.add_listener(bot_error_handler, name='on_slash_command_error')
bot.add_listener(bot_error_handler, name='on_message_command_error')

# load cogs for bot
cogs = [file.stem for file in Path('cogs').glob('*.py')] # type: ignore
for extension in cogs:
    bot.load_extension(f'cogs.{extension}')
logging.info(f'Cogs loaded: {", ".join(bot.cogs)}')

# deploy
if BOT_TOKEN is None:
    logging.error('Token required')
else:
    bot.run(BOT_TOKEN)
    userdb.close()
    cachedb.close()