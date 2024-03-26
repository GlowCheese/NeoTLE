import json
import warnings
from lv0 import *
import firebase_admin

from constants import CREDENTIALS
from google.cloud.firestore_v1 import Client
from firebase_admin import credentials, firestore

# suppress warnings
warnings.filterwarnings("ignore", category=UserWarning,
message="Detected filter using positional arguments. "
"Prefer using the 'filter' keyword argument instead.")

_cred = json.loads(CREDENTIALS)
_cred = credentials.Certificate(_cred)
if not firebase_admin._apps:
    firebase_admin.initialize_app(_cred)
_client: Client = firestore.client()

MAX_RR, AVG_DELTA, INITIAL_TRIES = 80, 20, 5
GITGUD_TAGS = "probabilities;brute force;geometry;dp;games;" \
    "combinatorics;graphs;interactive;math;matrices;greedy;" \
    "data structures;strings;constructive algorithms".split(';')


async def query_initial_rating(
    inter: disnake.ApplicationCommandInteraction, lim: int = None
) -> Rank:
    embed = embed_cheese(
        description=(
            f"**ℹ️{EM}|{EM}**Please select your "
            "initial rating to get started!"
        ),
        title="How do you rate your programming skill?"
    )
    await inter.edit_original_response(embed=embed, view=None)

    view = disnake.ui.View(timeout=30)
    select = disnake.ui.Select()
    for rank in RATED_RANKS[:lim] if lim else RATED_RANKS:
        low = max(800, rank.low)
        high = rank.high
        if high == 9999: high = "????"
        select.add_option(
            label=rank.title,
            description=f"{low} - {high}"
        )

    result: Rank = None
    @interaction_check(inter.author.id)
    async def select_callback(_: disnake.MessageInteraction):
        view.stop()
        await _.response.defer()

        nonlocal result
        for rank in RATED_RANKS:
            if rank.title == select.values[0]:
                result = rank
                break

    select.callback = select_callback
    await inter.edit_original_response(view=view.add_item(select))

    async def waiting_task():
        while not result: await asyncio.sleep(1)

    try:
        await asyncio.wait_for(waiting_task(), timeout=30)
        rating = max(result.low, 800)
        article = "an" if result.title == "Expert" else "a"
        desc = (
            f"**ℹ️{EM}|{EM}**Done. You're now {article} "
            f"**{result.title}** with a rating of **{rating}**!"
             "\n> _You may now want to use this command again._"
        )
        await inter.edit_original_response(
            view=None,
            embed=embed_success(description=desc)
        )
        return result
    
    except asyncio.TimeoutError:
        try:
            desc = f"**⚠️{EM}|{EM}**You didn't respond in time!"
            await inter.edit_original_response(
                view=None,
                embed=embed_neutral(description=desc)
            )
        finally:
            return None