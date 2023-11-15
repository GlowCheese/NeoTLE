import os
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')

TEMP_DIR   = 'data/temp'
ASSETS_DIR = 'data/assets'
FONTS_DIR = os.path.join(ASSETS_DIR, 'fonts')

CJK_BOLD    = os.path.join(FONTS_DIR, 'NotoSansCJK-Bold.ttc')
CJK_REGULAR = os.path.join(FONTS_DIR, 'NotoSansCJK-Regular.ttc')