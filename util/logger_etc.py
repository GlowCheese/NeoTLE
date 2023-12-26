import asyncio
import logging
import disnake
from core.constants import *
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
logging.getLogger('disnake.client').setLevel(logging.WARNING)
logging.getLogger('disnake.gateway').setLevel(logging.WARNING)


class Logging(commands.Cog, logging.Handler):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        logging.Handler.__init__(self)
        self.bot = bot
        self.task = None
        self.queue = asyncio.Queue()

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
            owner = await self.bot.fetch_user(self.bot.owner_id)
            if owner is not None:
                try:
                    try:
                        await owner.send(f'Jump Url: {record.jump_url}')
                    except AttributeError:
                        pass
                    filename = os.path.join(TEMP_DIR, 'msg.txt')
                    with open(filename, 'w') as f:
                        f.write(self.format(record))
                    await owner.send(file=disnake.File(filename))
                except:
                    self.handleError(record)

    def emit(self, record):
        self.queue.put_nowait(record)

    def close(self):
        if self.task:
            self.task.cancel()

def setup(bot: commands.AutoShardedInteractionBot):
    logging_cog = Logging(bot)
    logging_cog.setLevel(logging.WARNING)    
    logging_cog.setFormatter(logging.Formatter(fmt='{levelname} | {name} | {message}', style='{'))
    logging.getLogger().addHandler(logging_cog)

    bot.add_cog(logging_cog)