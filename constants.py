import os
import dotenv
dotenv.load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
CLIST_TOKEN = os.getenv("CLIST_TOKEN")
CREDENTIALS = os.getenv("CREDENTIALS")
DATABASE_URL = os.getenv("DATABASE_URL")

TEMP_DIR = "localdata/temp"
ASSETS_DIR = "localdata/assets"
FONTS_DIR = f"{ASSETS_DIR}/fonts"
AUTHOR_DB = f"{ASSETS_DIR}/author.db"
CONTESTS_DB = f"{ASSETS_DIR}/contests.json"

os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(FONTS_DIR, exist_ok=True)

GITGUD_DB = f"{TEMP_DIR}/gitgud.db"
GITLOG_DB = f"{TEMP_DIR}/gitlog.db"
DUELING_DB = f"{TEMP_DIR}/dueling.db"
REMINDER_DB = f"{TEMP_DIR}/reminder.db"

FAIL_GIFS = f"{ASSETS_DIR}/fails.txt"
CJK_BOLD = f"{FONTS_DIR}/NotoSansCJK-Bold.ttc"
CJK_REGULAR = f"{FONTS_DIR}/NotoSansCJK-Regular.ttc"
