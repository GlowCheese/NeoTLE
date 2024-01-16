import os

import dotenv
dotenv.load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')
CLIST_TOKEN = os.getenv('CLIST_TOKEN')
CREDENTIALS = os.getenv('CREDENTIALS')

TEMP_DIR   = 'data/temp'
ASSETS_DIR = 'data/assets'
FONTS_DIR  = f'{ASSETS_DIR}/fonts'

os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(FONTS_DIR, exist_ok=True)

FAIL_GIFS   = f'{ASSETS_DIR}/fails.txt'
CONTESTS_DB = f'{TEMP_DIR}/contests.json'
CJK_BOLD    = f'{FONTS_DIR}/NotoSansCJK-Bold.ttc'
CJK_REGULAR = f'{FONTS_DIR}/NotoSansCJK-Regular.ttc'