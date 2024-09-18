import os
import dotenv
dotenv.load_dotenv()

SHARD_ID = int(os.getenv("SHARD_ID"))
BOT_TOKEN = os.getenv("BOT_TOKEN")
CLIST_TOKEN = os.getenv("CLIST_TOKEN")
DATABASE_URL = os.getenv("DATABASE_URL")

TEMP_DIR = "localdata/temp"
ASSETS_DIR = "localdata/assets"
FONTS_DIR = f"{ASSETS_DIR}/fonts"
AUTHOR_DB = f"{ASSETS_DIR}/author.db"
CONTESTS_DB = f"{ASSETS_DIR}/contests.json"

os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(FONTS_DIR, exist_ok=True)

FAIL_GIFS = f"{ASSETS_DIR}/fails.txt"
CJK_BOLD = f"{FONTS_DIR}/NotoSansCJK-Bold.ttc"
CJK_REGULAR = f"{FONTS_DIR}/NotoSansCJK-Regular.ttc"
