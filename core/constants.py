import os
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')
CLIST_TOKEN = os.getenv('CLIST_TOKEN')
CREDENTIALS_JSON = os.getenv('CREDENTIALS_JSON')

TEMP_DIR   = 'data/temp'
ASSETS_DIR = 'data/assets'
FONTS_DIR = os.path.join(ASSETS_DIR, 'fonts')

os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(FONTS_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)

CONTESTS_DB = os.path.join(TEMP_DIR, 'contests.json')
CJK_BOLD    = os.path.join(FONTS_DIR, 'NotoSansCJK-Bold.ttc')
CJK_REGULAR = os.path.join(FONTS_DIR, 'NotoSansCJK-Regular.ttc')