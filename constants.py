import os
from dotenv import load_dotenv

load_dotenv()

OWNER_ID = os.getenv('OWNER_ID')
BOT_TOKEN = os.getenv('BOT_TOKEN')

DATA_DIR = 'data'
TEMP_DIR = os.path.join(DATA_DIR, 'temp')
ASSETS_DIR = os.path.join(DATA_DIR, 'assets')
FONTS_DIR = os.path.join(ASSETS_DIR, 'fonts')
NOTO_SANS_CJK_REGULAR_FONT_PATH = os.path.join(FONTS_DIR, 'NotoSansCJK-Regular.ttc')