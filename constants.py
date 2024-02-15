import os

import dotenv
dotenv.load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')
CLIST_TOKEN = os.getenv('CLIST_TOKEN')
CREDENTIALS = os.getenv('CREDENTIALS')

TEMP_DIR   = 'data/temp'
ASSETS_DIR = 'data/assets'
LOCAL_DIR  = 'data/local'
FONTS_DIR  = f'{ASSETS_DIR}/fonts'

os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(FONTS_DIR, exist_ok=True)

AUTHOR_DB   = f'{LOCAL_DIR}/author.db'
REMINDER_DB = f'{LOCAL_DIR}/reminder.db'

CONTESTS_DB = f'{LOCAL_DIR}/contests.json'
FAIL_GIFS   = f'{ASSETS_DIR}/fails.txt'
CJK_BOLD    = f'{FONTS_DIR}/NotoSansCJK-Bold.ttc'
CJK_REGULAR = f'{FONTS_DIR}/NotoSansCJK-Regular.ttc'