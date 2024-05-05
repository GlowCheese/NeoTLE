import pytest
import disnake

from disnake.ext import commands

from api import clist_api
from database import authordb
from constants import BOT_TOKEN
from cfobjs import Contest, Problem
from cfobjs import User, RatingChange
from api import cf_api, cf_dat, dc_api
from cfobjs import Submission, Ranklist

from lv0.rounds import ContestRound


# ---------------#
# Deploying bot #
# ---------------#


intents = disnake.Intents.default()
intents.members = True
bot = commands.AutoShardedInteractionBot(intents=intents)


@bot.event
async def on_ready():
    await bot.close()


if BOT_TOKEN is not None:
    bot.run(BOT_TOKEN)
else:
    print("Token required")


# -------------------#
# Testing goes here #
# -------------------#

class TestApi:
    @pytest.mark.asyncio
    async def test_connection(self):
        print(f"Logged in as {bot.user.name}")

    @pytest.mark.asyncio
    async def test_problemset(self):
        problems = await cf_dat.problem.info()
        assert isinstance(problems[0], Problem)
        print(f"Found {len(problems)} problems")

    @pytest.mark.asyncio
    async def test_cf_contest(self):
        contests = await cf_dat.contest.info()
        assert isinstance(contests[0], Contest)
        print(f"Found {len(contests)} contests")
        contests = await cf_dat.contest.latest()
        assert isinstance(contests[0], Contest)

    @pytest.mark.asyncio
    async def test_cf_ranklist(self):
        rl = await cf_dat.ranklist.top()
        assert isinstance(rl, Ranklist)
        print(f"Latest contest `{rl.contest.id}` "
              f"has {len(rl.problems)} problems")

    @pytest.mark.asyncio
    async def test_cf_user(self):
        (user,) = await cf_dat.user.info(["gluchie"])
        assert isinstance(user, User)
        print(f"Handle unmagic: gluchie -> {user.handle}")
        try:
            await cf_dat.user.info(["hi"])
            raise Exception
        except cf_api.HandleInvalidError:
            await cf_dat.user.update(["tourist"])
            assert "tourist" in cf_dat.user._data

    @pytest.mark.asyncio
    async def test_cf_status(self):
        try:
            status = await cf_api.user.status("gluchie")
            raise Exception
        except cf_api.HandleInvalidError:
            status = await cf_api.user.status("GlowCheese", "+ac +unique")
            assert isinstance(status[0], Submission)
            print(f"User `gluchie` has solved {len(status)} problems")

    @pytest.mark.asyncio
    async def test_cf_rating(self):
        try:
            changes = await cf_api.user.rating("gluchie")
            raise Exception
        except cf_api.HandleInvalidError:
            changes = await cf_api.user.rating("GlowCheese", "d>=01012024")
            assert isinstance(changes[0], RatingChange)
            print(f"Number of contests participated since 2024: {len(changes)}")

    @pytest.mark.asyncio
    async def test_dc_user(self):
        id = await dc_api.id("gluchie")
        user = await bot.getch_user(id)
        assert user.name == "glowcheese"
        assert "GlowCheese" == await dc_api.handle(id)
        print(f"Handle `gluchie` is associated with: {user.name}")

    @pytest.mark.asyncio
    async def test_clist(self):
        rounds = clist_api.future(["codeforces.com"])
        assert isinstance(rounds[0], ContestRound)
        assert rounds[0].website == "codeforces.com"
        print(f"Upcoming contest: {rounds[0].url}")
        rounds = clist_api.finished(["atcoder.jp"])
        assert isinstance(rounds[0], ContestRound)
        assert rounds[0].website == "atcoder.jp"


class TestDb:
    @pytest.mark.asyncio
    async def test_author(self):
        assert authordb.check(["GlowCheese"], 1713)
        assert authordb.check(["thanhchauns2"], 1713)
        assert authordb.check(["GlowCheese", "thanhchauns2"], 1713)
        assert not authordb.check(["TrendBattles"], 1713)
        print(f"get_authors(1968) = {authordb.get_authors(1968)}")
