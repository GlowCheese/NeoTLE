import json
import warnings
from lv0 import *
from cfobjs import *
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
            f"Please select your "
            "initial rating to get started!"
        ),
        title="How do you rate your programming skill?"
    )
    embed.set_footer(text=(
        "You CANNOT change your "
        "initial rating once it is set!"
    ))
    await inter.edit_original_response(embed=embed, view=None)

    view = disnake.ui.View(timeout=20)
    select = disnake.ui.Select()
    ranks = RANKS[1:lim+1] if lim else RANKS[1:]

    for rank in ranks:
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
        for rank in ranks:
            if rank.title == select.values[0]:
                result = rank
                break

    select.callback = select_callback
    await inter.edit_original_response(view=view.add_item(select))

    for _ in range(20):
        await asyncio.sleep(1)
        if not result: continue

        rating = max(result.low, 800)
        article = "an" if result.title == "Expert" else "a"
        desc = (
            f"Done. You're now {article} "
            f"**{result.title}** with a rating of **{rating}**!"
             "\n> _You may now want to use this command again._"
        )
        await inter.edit_original_response(
            view=None,
            embed=embed_success(description=desc)
        )
        return result
    
    try:
        desc = f"**⚠️{EM}|{EM}**You didn't respond in time!"
        await inter.edit_original_response(
            view=None,
            embed=embed_neutral(description=(desc))
        )
    except:
        pass
    finally:
        return None