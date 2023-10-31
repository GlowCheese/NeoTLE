import asyncio
import logging
from constants import *
from disnake.ext import commands

logging.basicConfig(
    format='\033[1;32m{asctime} \033[1;37m| '
           '\033[1;34m{levelname} \033[1;37m| '
           '\033[1;31m{name} \033[1;37m| '
           '\033[1;37m{message}',
    level=logging.INFO,
    style='{', datefmt='%d.%m %H:%M'
)
logger = logging.getLogger(__name__)

class Logging(commands.Cog, logging.Handler):
    def __init__(self, bot: commands.AutoShardedInteractionBot, owner_id: int):
        logging.Handler.__init__(self)
        self.bot = bot
        self.owner_id = owner_id
        self.queue = asyncio.Queue()
        self.task = None

    @commands.Cog.listener()
    async def on_ready(self):
        self.task = asyncio.create_task(self._log_task())
        
        print()
        logger.info('************************************************************')
        logger.info(f'***{f"Logged in as {self.bot.user}":^{60 - 6}}***')
        logger.info('************************************************************')
        print()

    async def _log_task(self):
        while True:
            record = await self.queue.get()
            owner = await self.bot.fetch_user(self.owner_id)
            if owner is not None:
                try:
                    msg = self.format(record)
                    if len(msg) <= 4000 - 6:
                        await owner.send(f'```{msg}```')
                    else:
                        await owner.send('Sir! Please check log, critical error occurred :(')
                except:
                    self.handleError(record)

    def emit(self, record):
        self.queue.put_nowait(record)

    def close(self):
        if self.task:
            self.task.cancel()

def setup(bot: commands.AutoShardedInteractionBot):
    if OWNER_ID is None:
        logger.warning('Skipping installation of logging cog as owner ID is not provided.')
        return
    
    logging_cog = Logging(bot, int(OWNER_ID))
    logging_cog.setLevel(logging.WARNING)    
    logging_cog.setFormatter(logging.Formatter(fmt='{levelname} | {name} | {message}', style='{'))
    logging.getLogger().addHandler(logging_cog)

    bot.add_cog(logging_cog)