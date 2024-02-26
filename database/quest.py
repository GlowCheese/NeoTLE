import disnake
import logging
import functools

from lv0 import *
from lv1.wrapper import *
from database import _client
from disnake.ext import tasks

db = _client.collection('quest')
logger = logging.getLogger(__name__)

WEEKLY_POINTS_GOAL = 5
DAILY_GITGUDS_GOAL = 2
DAILY_DUELS_GOAL   = 3
WEEKLY_GITGUDS_GOAL = 6 * DAILY_GITGUDS_GOAL
WEEKLY_DUELS_GOAL   = 6 * DAILY_DUELS_GOAL

@tasks.loop(hours=24)
async def reset_daily_values():
    for doc in db.stream():
        if doc.get("bot_fanatic"):
            doc.reference.update({
                "daily": {
                    "duels": 0,
                    "gitguds": 0
                },
            })
    logger.info("Daily quests have been reset.")

@reset_daily_values.before_loop
async def before_reset():
    now = datetime.now(timezone(timedelta(hours=7)))
    if now.hour >= 0:
        wait_time = 24 - now.hour
    else:
        wait_time = 0
    await asyncio.sleep(wait_time * 60 * 60)

def is_beta_tester(userid):
    doc = db.document(str(userid)).get()
    return doc.get("beta_tester") if doc.exists else False

def is_bot_fanatic(userid):
    doc = db.document(str(userid)).get()
    return doc.get("bot_fanatic") if doc.exists else False

def get_credit(userid):
    return db.document(str(userid)).get().get("credit")

def get_points(userid):
    return db.document(str(userid)).get().get("points")

def get_daily(userid):
    return db.document(str(userid)).get().get("daily")

def get_weekly(userid):
    return db.document(str(userid)).get().get("weekly")

def add_credit(userid, amount):
    db.document(str(userid)).update({
        "credit": get_credit(userid) + amount
    })

def add_points(userid, points):
    db.document(str(userid)).update({
        "points": min(
            WEEKLY_POINTS_GOAL,
            get_points(userid) + points
        )
    })
    add_credit(userid, points * 10000)

def add_gitguds(userid):
    if not is_bot_fanatic(userid): return
    if (gitguds := get_daily(userid)["gitguds"]) == DAILY_GITGUDS_GOAL:
        return
    db.document(str(userid)).update({
        "daily.gitguds": gitguds + 1,
        "weekly.gitguds": get_weekly(userid).get("gitguds") + 1
    })
    add_credit(userid, 1000)

def add_duels(userid):
    if not is_bot_fanatic(userid): return
    if (duels := get_daily(userid)["duels"]) == DAILY_DUELS_GOAL:
        return
    db.document(str(userid)).update({
        "daily.duels": duels + 1,
        "weekly.duels": get_weekly(userid).get("duels") + 1
    })
    add_credit(userid, 1000)

def clear():
    for doc in db.stream():
        if doc.get("beta_tester"):
            doc.reference.update({
                "points": 0
            })
        if doc.get("bot_fanatic"):
            doc.reference.update({
                "daily": {
                    "duels": 0,
                    "gitguds": 0
                },
                "weekly": {
                    "duels": 0,
                    "gitguds": 0
                }
            })
    
def clear_credit(userid: int):
    db.document(str(userid)).update({
        "credit": 0
    })

def is_devor():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, 
                    member: disnake.Member, *args, **kwargs):
            member = member or inter.author
            if is_bot_fanatic(member.id) or is_beta_tester(member.id):
                await fun(self, inter, member, *args, **kwargs)
            else:
                raise OrdinaryWarning("You're not allowed to use this command.")
        return f
    return guard