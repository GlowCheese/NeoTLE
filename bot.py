import disnake
import logging

from db import dbinit
from constants import *
from pathlib import Path
from util import cachesys
from disnake.ext import commands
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
dbinit.dbinit()
bot.load_extension('util.cachesys')

# error handler
bot.add_listener(bot_error_handler, name='on_user_command_error')
bot.add_listener(bot_error_handler, name='on_slash_command_error')
bot.add_listener(bot_error_handler, name='on_message_command_error')



""" =================================================== """
""" |                 LOAD EXTENSIONS                 | """
""" =================================================== """

cogs = [file.stem for file in Path('cogs').glob('*.py')] # type: ignore
for extension in cogs:
    bot.load_extension(f'cogs.{extension}')
logging.info(f'Cogs loaded: {", ".join(bot.cogs)}')



""" ========================================== """
""" |                 DEPLOY                 | """
""" ========================================== """

if BOT_TOKEN is None:
    logging.error('Token required')
else:
    bot.run(BOT_TOKEN)
    dbinit.dbexit()