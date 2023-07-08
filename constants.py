import os
from dotenv import load_dotenv

load_dotenv()

OWNER_ID = os.getenv('OWNER_ID')
BOT_TOKEN = os.getenv('BOT_TOKEN')